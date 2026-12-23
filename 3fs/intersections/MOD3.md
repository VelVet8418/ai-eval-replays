# Two square cases ruled out modulo three

The initial bounds at 29 disks and width eight are one and two. The automatic degree is eight and the group count is 29. Each disk has 8 × 7 = 56 shared incidences across its 28 peers. The cap forces every pair to share exactly two groups. At width 21 the same argument forces exactly 15 shared groups. Complementing all entries in the second incidence matrix gives the first case, since 29 − 2 × 21 + 15 = 2.

Suppose the 29 by 29 binary matrix X exists for width eight. Its row Gram matrix is

    XXᵀ = 6I + 2J,

where J is all ones. The eigenvalues are 64 once and 6 with multiplicity 28. Thus |det X| = 8 × 6¹⁴. This passes the [square determinant test](GRAM.md).

## A dimension obstruction

Work modulo three. If X has rank s in this field, elimination on its rows can be performed with integer operations whose determinants are nonzero modulo three. The last 29−s rows of the transformed integer matrix are then divisible by three. So 3 raised to 29−s divides det X. The determinant above has exactly 14 factors of three, giving s ≥ 15.

Subtract the last row from every other row. The span W of the resulting differences has dimension at least s−1 ≥ 14, since adjoining the last row recovers the full row space. Each difference belongs to the zero-sum subspace H of dimension 28. In addition every pair of differences, including a difference with itself, has dot product zero. Indeed all entries of XXᵀ reduce to two.

In the basis eᵢ−e₂₉ for 1 ≤ i ≤ 28 the Gram matrix of H is I + J, with determinant 29 ≡ 2 modulo three. The form is nondegenerate. As W is contained in its orthogonal complement **inside H**, its dimension is at most 14 and therefore exactly 14.

Extend a basis of W to a basis of H. The Gram matrix now has block form

    [ 0   B ]
    [ Bᵀ  C ]

with 14 by 14 blocks. Swapping the block columns shows its determinant is (−1)¹⁴ det(B)², a nonzero square. A change of basis multiplies a Gram determinant by a nonzero square. But two is a nonsquare modulo three, a contradiction.

This excludes the two specified initial windows. The argument uses the exact pair totals and the square dimensions. The [classification checker](classify.py) checks the parameters and arithmetic. Its checks complement the reasoning above and do not constitute a formal proof assistant verification.
